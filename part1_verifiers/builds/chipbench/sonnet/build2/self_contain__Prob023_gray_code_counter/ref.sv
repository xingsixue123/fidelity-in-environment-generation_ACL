// Reference model: 4-bit Gray counter that advances once every two clock edges.
// After the (async, active-low) reset the first edge only arms the divide-by-two phase, the second edge
// produces 0001, the fourth 0011, ... (16 Gray values, then wraps).
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg phase;   // 0: next edge is the "wait" edge, 1: next edge increments

    function [3:0] gray2bin(input [3:0] g);
        begin
            gray2bin[3] = g[3];
            gray2bin[2] = g[3] ^ g[2];
            gray2bin[1] = g[3] ^ g[2] ^ g[1];
            gray2bin[0] = g[3] ^ g[2] ^ g[1] ^ g[0];
        end
    endfunction

    function [3:0] bin2gray(input [3:0] b);
        bin2gray = b ^ (b >> 1);
    endfunction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            gray_out <= 4'b0000;
            phase    <= 1'b0;
        end else begin
            phase <= ~phase;
            if (phase) gray_out <= bin2gray(gray2bin(gray_out) + 4'd1);
        end
    end
endmodule
