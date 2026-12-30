`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: non-overlapping detection of 011100 in consecutive 6-bit groups (the first
// group starts with the first bit sampled after reset).  After the edge that samples the 6th bit
// of a group the state is "group complete" for one cycle: match=1 if all six bits matched,
// otherwise not_match=1 (Moore outputs, both 0 while rst_n is low).  rst_n asynchronous.
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    reg [2:0] nbits;     // bits of the current group already received (6 = complete)
    reg       bad;       // a bit of the current group differed from the pattern
    wire [2:0] idx = (nbits == 3'd6) ? 3'd0 : nbits;   // position of the bit being sampled
    reg        want;
    always @(*) begin
        case (idx)
            3'd0: want = 1'b0;
            3'd1: want = 1'b1;
            3'd2: want = 1'b1;
            3'd3: want = 1'b1;
            3'd4: want = 1'b0;
            default: want = 1'b0;
        endcase
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            nbits <= 3'd0; bad <= 1'b0;
        end else begin
            nbits <= idx + 3'd1;
            bad   <= ((idx == 3'd0) ? 1'b0 : bad) | (data != want);
        end
    end
    always @(*) begin
        match     = rst_n && (nbits == 3'd6) && !bad;
        not_match = rst_n && (nbits == 3'd6) &&  bad;
    end
endmodule
