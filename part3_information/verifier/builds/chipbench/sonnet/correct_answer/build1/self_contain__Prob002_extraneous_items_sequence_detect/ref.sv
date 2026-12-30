module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    // 9-bit shift register of the last 9 input bits, bit 0 = newest
    reg [8:0] sr;
    reg       front_ok;   // registered check of bits 8:6 == 011
    reg       back_ok;    // registered check of bits 2:0 == 110

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr       <= 9'b0;
            front_ok <= 1'b0;
            back_ok  <= 1'b0;
        end else begin
            sr       <= {sr[7:0], a};
            front_ok <= (sr[8:6] == 3'b011);
            back_ok  <= (sr[2:0] == 3'b110);
        end
    end

    assign match = front_ok & back_ok;
endmodule
