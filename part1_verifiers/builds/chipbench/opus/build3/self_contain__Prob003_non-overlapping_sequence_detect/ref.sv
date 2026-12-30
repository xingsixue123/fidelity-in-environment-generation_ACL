// Reference model: non-overlapping detection of 011100 in groups of 6 bits, the first group starting
// with the first rising edge after reset release. Moore outputs: in the cycle after the edge that
// samples the 6th bit of a group, match=1 (group == 011100) or not_match=1 (otherwise); both are 0
// at all other times and while rst_n is low (asynchronous active-low reset).
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [5:0] PATTERN = 6'b011100;   // first bit is PATTERN[5]
    reg [2:0] pos;      // index of the next bit within the group (0..5)
    reg       ok;       // all bits of the group so far matched
    reg       done_match, done_fail;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pos <= 3'd0; ok <= 1'b1; done_match <= 1'b0; done_fail <= 1'b0;
        end else begin
            if (pos == 3'd5) begin
                done_match <= ok && (data == PATTERN[0]);
                done_fail  <= !(ok && (data == PATTERN[0]));
                pos <= 3'd0;
                ok  <= 1'b1;
            end else begin
                done_match <= 1'b0;
                done_fail  <= 1'b0;
                ok  <= ok && (data == PATTERN[5 - pos]);
                pos <= pos + 3'd1;
            end
        end
    end

    always @(*) begin
        if (!rst_n) begin match = 1'b0; not_match = 1'b0; end
        else begin match = done_match; not_match = done_fail; end
    end
endmodule
