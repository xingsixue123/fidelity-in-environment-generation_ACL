// Reference model: non-overlapping detection of 011100 in consecutive 6-bit groups.
// cnt counts the bits of the current group already received (6 = group complete), err records a mismatch.
// match / not_match are Moore outputs: asserted only in the cycle after the 6th bit of a group was sampled
// (state "group complete"), and forced to 0 while rst_n is low. Async active-low reset.
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [5:0] PAT = 6'b011100;
    reg [2:0] cnt;
    reg       err;
    wire [2:0] pos = (cnt == 3'd6) ? 3'd0 : cnt;     // index of the bit being sampled at the next edge
    wire       exp_bit = PAT[3'd5 - pos];
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0;
            err <= 1'b0;
        end else begin
            cnt <= pos + 3'd1;
            err <= ((pos == 3'd0) ? 1'b0 : err) | (data != exp_bit);
        end
    end
    always @(*) begin
        match     = rst_n && (cnt == 3'd6) && !err;
        not_match = rst_n && (cnt == 3'd6) &&  err;
    end
endmodule
