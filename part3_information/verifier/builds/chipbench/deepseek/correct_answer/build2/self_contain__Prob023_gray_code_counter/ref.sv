module RefModule (
    input             clk,
    input             rst_n,    // active-low asynchronous reset
    output reg [3:0]  gray_out
);
    reg       ph;     // toggles each clock; the counter advances every other clock
    reg [3:0] bin;    // binary value used for the increment

    // Gray -> binary
    function [3:0] gray2bin;
        input [3:0] g;
        begin
            gray2bin[3] = g[3];
            gray2bin[2] = gray2bin[3] ^ g[2];
            gray2bin[1] = gray2bin[2] ^ g[1];
            gray2bin[0] = gray2bin[1] ^ g[0];
        end
    endfunction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            gray_out <= 4'b0000;
            ph       <= 1'b0;
        end else begin
            ph <= ~ph;
            if (ph) begin
                bin      = gray2bin(gray_out) + 4'd1;   // Gray -> binary, increment
                gray_out <= bin ^ (bin >> 1);           // binary -> Gray
            end
        end
    end
endmodule
