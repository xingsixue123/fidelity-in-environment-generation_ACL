// Reference: Moore FSM (group-position counter + "error seen" flag), asynchronous active-low reset.
// Bits are consumed in aligned groups of 6 (first group starts right after reset). After the 6th bit of a group is
// clocked in the machine sits in the "done" state (cnt==6) for exactly one clock cycle, in which
// match = group==011100 and not_match = group!=011100. Both outputs are combinational functions of the state only
// and are forced to 0 while rst_n is low.
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [5:0] PAT = 6'b011100;
    reg [2:0] cnt;      // number of bits of the current group received (6 = group complete)
    reg       err;      // a bit of the current group differed from PAT
    wire [2:0] pos = (cnt == 3'd6) ? 3'd0 : cnt;     // position (0..5) of the bit being sampled now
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
