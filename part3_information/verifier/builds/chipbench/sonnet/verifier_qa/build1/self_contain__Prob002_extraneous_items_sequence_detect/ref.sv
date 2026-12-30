// Reference: 9-bit shift register; front half (bits 8:6 == 011) and back half (bits 2:0 == 110) are each registered once,
// match = front_r & back_r  -> match rises on the 2nd clock edge after the last pattern bit has been sampled.
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] sr;
    reg       front_r, back_r;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr      <= 9'b0;
            front_r <= 1'b0;
            back_r  <= 1'b0;
        end else begin
            sr      <= {sr[7:0], a};
            front_r <= (sr[8:6] == 3'b011);
            back_r  <= (sr[2:0] == 3'b110);
        end
    end

    assign match = front_r & back_r;
endmodule
