module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    output reg match,
    output reg not_match
);
    // State: number of bits of the current 6-bit group already received (6 = group complete)
    // plus a flag telling whether all bits received so far in the group agree with 011100.
    localparam [5:0] PAT = 6'b011100;

    reg [2:0] cnt;
    reg       ok;

    wire       first   = (cnt == 3'd0) || (cnt == 3'd6);   // the next bit opens a new group
    wire [2:0] idx     = first ? 3'd0 : cnt;               // position of the next bit in its group
    wire       exp_bit = PAT[3'd5 - idx];

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0;
            ok  <= 1'b1;
        end else begin
            cnt <= idx + 3'd1;
            ok  <= (first ? 1'b1 : ok) & (data == exp_bit);
        end
    end

    // Moore outputs, a function of the state only; both low while rst_n is low
    always @(*) begin
        match     = 1'b0;
        not_match = 1'b0;
        if (rst_n && cnt == 3'd6) begin
            if (ok) match = 1'b1;
            else    not_match = 1'b1;
        end
    end
endmodule
