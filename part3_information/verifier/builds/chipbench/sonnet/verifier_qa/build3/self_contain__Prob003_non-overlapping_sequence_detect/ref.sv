module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    output reg match,
    output reg not_match
);
    // Moore machine over groups of six bits (target 011100, first bit first).
    //   cnt/ok : bits of the current group consumed so far (0..5) and whether they all matched
    //   fin/fok: the previous edge consumed the 6th bit of a group (fin) and whether that group matched (fok)
    // The outputs depend on the state only (and are forced to 0 while rst_n is low).
    // In the state after the 6th bit (fin=1) the next edge consumes the first bit of the next group.
    localparam [5:0] SEQ = 6'b011100;

    reg [2:0] cnt;
    reg       ok, fin, fok;

    reg [2:0] p;
    reg       okin, nok;

    always @(*) begin
        p    = fin ? 3'd0 : cnt;
        okin = fin ? 1'b1 : ok;
        nok  = okin & (data == SEQ[3'd5 - p]);
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0;
            ok  <= 1'b1;
            fin <= 1'b0;
            fok <= 1'b0;
        end else if (p == 3'd5) begin
            cnt <= 3'd0;
            ok  <= 1'b1;
            fin <= 1'b1;
            fok <= nok;
        end else begin
            cnt <= p + 3'd1;
            ok  <= nok;
            fin <= 1'b0;
            fok <= 1'b0;
        end
    end

    always @(*) begin
        match     = rst_n & fin & fok;
        not_match = rst_n & fin & ~fok;
    end
endmodule
