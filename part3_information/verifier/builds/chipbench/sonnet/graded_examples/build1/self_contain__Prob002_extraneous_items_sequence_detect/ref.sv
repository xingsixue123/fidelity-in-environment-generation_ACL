`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    // 9-bit shift register holding the last 9 inputs (a_tem[0] = newest)
    reg [8:0] a_tem;
    reg       match_f;   // registered "front half = 011" check
    reg       match_b;   // registered "back half  = 110" check

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem   <= 9'b0;
            match_f <= 1'b0;
            match_b <= 1'b0;
        end else begin
            a_tem   <= {a_tem[7:0], a};
            match_f <= (a_tem[8:6] == 3'b011);
            match_b <= (a_tem[2:0] == 3'b110);
        end
    end

    // pattern's last bit is sampled at edge E (-> a_tem), the halves are registered at E+1, so match is high after the 2nd edge
    assign match = match_f & match_b;
endmodule
