// Reference: detect 011XXX110 (first bit oldest). 9-bit shift register, front/back checks each
// registered once and ANDed -> match high after the 2nd rising edge following the last bit.
// Asynchronous active-low reset.
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] sr;
    reg       m_front, m_back;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr <= 9'b0; m_front <= 1'b0; m_back <= 1'b0;
        end else begin
            sr      <= {sr[7:0], a};
            m_front <= (sr[8:6] == 3'b011);
            m_back  <= (sr[2:0] == 3'b110);
        end
    end
    assign match = m_front & m_back;
endmodule
