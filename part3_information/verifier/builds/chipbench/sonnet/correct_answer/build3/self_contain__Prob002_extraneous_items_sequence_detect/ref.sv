// Reference model: 011XXX110 detector, two cycles of latency (front and back halves registered separately, then ANDed)
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] sr;       // last 9 input bits, newest in bit 0
    reg       front_q;  // registered "bits 8:6 == 011"
    reg       back_q;   // registered "bits 2:0 == 110"

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr      <= 9'b0;
            front_q <= 1'b0;
            back_q  <= 1'b0;
        end else begin
            sr      <= {sr[7:0], a};
            front_q <= (sr[8:6] == 3'b011);
            back_q  <= (sr[2:0] == 3'b110);
        end
    end

    assign match = front_q & back_q;
endmodule
