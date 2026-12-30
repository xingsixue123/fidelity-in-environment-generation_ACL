module RefModule(
    input  logic clk,
    input  logic rst_n,
    output logic [3:0] gray_out
);
    logic [3:0] gray, prior;
    always_comb gray = (gray_out >> 1) ^ gray_out;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) gray_out <= 0;
        else gray_out <= ((gray >> 1) ^ gray) + 1;
    end
endmodule
