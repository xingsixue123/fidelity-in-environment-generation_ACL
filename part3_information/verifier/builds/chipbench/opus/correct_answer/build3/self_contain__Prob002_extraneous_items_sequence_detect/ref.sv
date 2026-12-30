// Reference model: 9-bit shift register (bit 0 = newest), match with two cycles of latency:
// front/back halves (sr[8:6]==011, sr[2:0]==110) are registered at the edge after the last bit has been
// shifted in, and match = front & back. Asynchronous active-low reset clears everything.
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] sr;
    reg front, back;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr <= 9'd0; front <= 1'b0; back <= 1'b0;
        end else begin
            sr    <= {sr[7:0], a};
            front <= (sr[8:6] == 3'b011);
            back  <= (sr[2:0] == 3'b110);
        end
    end
    assign match = front & back;
endmodule
