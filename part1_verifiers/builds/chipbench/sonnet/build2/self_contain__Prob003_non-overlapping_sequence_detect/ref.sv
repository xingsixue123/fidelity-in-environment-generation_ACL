// Reference: groups of six consecutive input bits, pattern 011100 (first bit received = 0).
// Moore outputs: after the edge that samples the 6th bit of a group the machine is in a "done" state
// (match for a matching group, not_match for any other group) for exactly one cycle; that state also acts
// as the start state of the next group. Outputs are combinational functions of the state only, both 0 while rst_n is low.
// Asynchronous active-low reset: state returns to "start of a group".
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    output reg match,
    output reg not_match
);
    reg [2:0] pos;       // index of the next bit within the group (0..5)
    reg       ok;        // all bits of the current group so far agree with the pattern
    reg       done_m, done_n;

    wire [5:0] pattern = 6'b011100;                 // pattern[5] is the first bit
    wire       exp_bit = pattern[3'd5 - pos];
    wire       ok_now  = ((pos == 3'd0) ? 1'b1 : ok) & (data == exp_bit);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pos    <= 3'd0;
            ok     <= 1'b1;
            done_m <= 1'b0;
            done_n <= 1'b0;
        end else begin
            if (pos == 3'd5) begin
                pos    <= 3'd0;
                ok     <= 1'b1;
                done_m <= ok_now;
                done_n <= ~ok_now;
            end else begin
                pos    <= pos + 3'd1;
                ok     <= ok_now;
                done_m <= 1'b0;
                done_n <= 1'b0;
            end
        end
    end

    always @(*) begin
        match     = rst_n & done_m;
        not_match = rst_n & done_n;
    end
endmodule
