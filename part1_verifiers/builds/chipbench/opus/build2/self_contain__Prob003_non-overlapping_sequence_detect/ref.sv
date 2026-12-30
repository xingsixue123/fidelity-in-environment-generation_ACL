`timescale 1 ps/1 ps
// Reference: non-overlapping detection of 011100 in consecutive 6-bit groups.
// The first bit sampled after reset starts group 1. The 6th rising edge of a group moves the
// FSM into a DONE_MATCH or DONE_NOMATCH state; match / not_match are Moore outputs of that
// state (high in the cycle after the edge sampling the 6th bit), 0 while rst_n is low.
// The DONE states also act as "position 0" of the next group.
module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    output reg  match,
    output reg  not_match
);
    localparam logic [5:0] PAT = 6'b011100;   // PAT[5] is the first bit of a group
    reg [2:0] pos;        // number of bits of the current group already received
    reg       ok;         // all bits of the current group matched so far
    reg       done_m, done_n;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pos <= 3'd0; ok <= 1'b1; done_m <= 1'b0; done_n <= 1'b0;
        end else if (pos == 3'd5) begin
            pos    <= 3'd0;
            ok     <= 1'b1;
            done_m <=  (ok && data == PAT[0]);
            done_n <= !(ok && data == PAT[0]);
        end else begin
            pos    <= pos + 3'd1;
            ok     <= ok && (data == PAT[5 - pos]);
            done_m <= 1'b0;
            done_n <= 1'b0;
        end
    end

    always @* begin
        match     = rst_n && done_m;
        not_match = rst_n && done_n;
    end
endmodule
