module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    wire [3:0] bin_w;
    reg  [3:0] bin_reg;

    assign bin_w[3] = gray_out[3];
    assign bin_w[2] = gray_out[3] ^ gray_out[2];
    assign bin_w[1] = gray_out[3] ^ gray_out[2] ^ gray_out[1];
    assign bin_w[0] = gray_out[3] ^ gray_out[2] ^ gray_out[1] ^ gray_out[0];

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bin_reg  <= 4'd0;
            gray_out <= 4'd0;
        end else begin
            bin_reg  <= bin_w + 4'd1;
            gray_out <= (bin_reg >> 1) ^ bin_reg;
        end
    end

endmodule
