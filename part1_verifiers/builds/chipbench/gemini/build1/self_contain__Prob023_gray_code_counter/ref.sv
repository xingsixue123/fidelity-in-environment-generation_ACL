module RefModule (
    input  logic       clk,
    input  logic       rst_n,
    output reg   [3:0] gray_out
);
    logic [3:0] bin_out;
    wire  [3:0] gray_to_bin;

    assign gray_to_bin[3] = gray_out[3];
    assign gray_to_bin[2] = gray_to_bin[3] ^ gray_out[2];
    assign gray_to_bin[1] = gray_to_bin[2] ^ gray_out[1];
    assign gray_to_bin[0] = gray_to_bin[1] ^ gray_out[0];

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            bin_out <= 4'd0;
        else
            bin_out <= gray_to_bin + 4'd1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            gray_out <= 4'd0;
        else
            gray_out <= (bin_out >> 1) ^ bin_out;
    end
endmodule
