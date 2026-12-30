module RefModule(input clk, rst_n, input logic [7:0] a, b, c,
    output logic [7:0] d);
    logic [7:0] min1, min2;
    logic [7:0] min_sampled;
    always_comb begin
        min1 = (a < b) ? a : b;
        min2 = (min1 < c) ? min1 : c;
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin min_sampled <= 0; d <= 0; end
        else begin min_sampled <= min2; d <= min_sampled; end
    end
endmodule
