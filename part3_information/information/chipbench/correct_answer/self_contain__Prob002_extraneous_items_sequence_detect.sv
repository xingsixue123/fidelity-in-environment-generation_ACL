module TopModule(input clk, rst_n, a, output match);
  reg [8:0] sr; reg front, back;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin sr <= 0; front <= 0; back <= 0; end
    else begin
      sr <= {sr[7:0], a};
      front <= (sr[8:6] == 3'b011);
      back <= (sr[2:0] == 3'b110);
    end
  end
  assign match = front & back;
endmodule
