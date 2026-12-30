module TopModule(input clk, input rst_n, output reg data);
  reg [5:0] sh;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin sh <= 6'b001011; data <= 1'b0; end
    else begin sh <= {sh[4:0], sh[5]}; data <= sh[5]; end
  end
endmodule
