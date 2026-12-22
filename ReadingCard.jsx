function ReadingCard({ title, value, unit}) {

    return (
        <div className="reading-card">
            <h2>{title}</h2>
            <div className="reading-value">
                <span>{value ?? "—"}</span>
                {value != null && <span className="unit">{unit}</span>}
            </div>
        </div>
    );

}

export default ReadingCard;
