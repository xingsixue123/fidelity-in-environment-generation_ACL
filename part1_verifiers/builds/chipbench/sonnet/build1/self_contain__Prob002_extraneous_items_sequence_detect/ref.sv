module RefModule (
  input clk, rst_n, a,
  output match
);
  reg [8:0] sr;
  reg mf, mb;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      sr <= 9'b0; mf <= 1'b0; mb <= 1'b0;
    end else begin
      sr <= {sr[7:0], a};
      mf <= (sr[8:6] == 3'b011);
      mb <= (sr[2:0] == 3'b110);
    end
  end
  assign match = mf & mb;
endmodule
