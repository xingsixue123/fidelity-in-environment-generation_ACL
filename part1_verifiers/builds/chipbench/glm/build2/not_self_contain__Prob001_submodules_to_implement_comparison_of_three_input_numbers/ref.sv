module RefModule(
    input clk, rst_n, input [7:0] a, b, c, output logic [7:0] d
);
    logic [7:0] min1;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin min1 <= 0; d <= 0; end
        else begin
            min1 <= ((a < b ? a : b) < c) ? (a < b ? a : b) : c;
            d <= min1;
        end
    end
endmodule
