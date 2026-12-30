module TopModule(input clk, input rst_n, input valid_in, input [7:0] data_in,
                 output reg valid_out, output reg [15:0] data_out);
  reg have;
  reg [7:0] first;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin have <= 0; first <= 0; valid_out <= 0; data_out <= 0; end
    else begin
      valid_out <= 1'b0;
      if (valid_in) begin
        if (have) begin data_out <= {first, data_in}; valid_out <= 1'b1; have <= 1'b0; end
        else begin first <= data_in; have <= 1'b1; end
      end
    end
  end
endmodule
