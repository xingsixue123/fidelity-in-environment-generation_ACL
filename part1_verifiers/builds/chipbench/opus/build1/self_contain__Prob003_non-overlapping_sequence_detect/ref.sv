// Reference: non-overlapping detection of 011100 in consecutive 6-bit groups (group boundaries
// counted from reset release). Moore outputs: in the cycle after the edge that samples the 6th
// bit of a group, exactly one of match / not_match is 1. Both 0 while rst_n is low.
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [5:0] PAT = 6'b011100;   // PAT[5] is the first bit of a group
    reg [2:0] pos;      // bits of the current group received so far (0..6)
    reg       good;     // all received bits of the group matched so far
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pos <= 3'd0; good <= 1'b1;
        end else if (pos == 3'd0 || pos == 3'd6) begin
            pos <= 3'd1; good <= (data == PAT[5]);
        end else begin
            pos <= pos + 3'd1; good <= good & (data == PAT[3'd5 - pos]);
        end
    end
    always @(*) begin
        match     = rst_n & (pos == 3'd6) &  good;
        not_match = rst_n & (pos == 3'd6) & ~good;
    end
endmodule
