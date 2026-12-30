module RefModule #(
  parameter WIDTH = 8,
  parameter DEPTH = 16
) (
  input clk,
  input rst_n,
  input winc,
  input rinc,
  input [WIDTH-1:0] wdata,
  output wfull,
  output rempty,
  output reg [WIDTH-1:0] rdata
);
  localparam AW = $clog2(DEPTH);
  reg [WIDTH-1:0] mem [0:DEPTH-1];
  reg [AW:0] wbin, rbin;
  integer i;

  assign wfull  = (wbin[AW] != rbin[AW]) && (wbin[AW-1:0] == rbin[AW-1:0]);
  assign rempty = (wbin == rbin);

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wbin <= {(AW+1){1'b0}};
      rbin <= {(AW+1){1'b0}};
      rdata <= {WIDTH{1'b0}};
      for (i = 0; i < DEPTH; i = i + 1)
        mem[i] <= {WIDTH{1'b0}};
    end else begin
      if (winc && !wfull) begin
        mem[wbin[AW-1:0]] <= wdata;
        wbin <= wbin + 1'b1;
      end
      if (rinc && !rempty) begin
        rdata <= mem[rbin[AW-1:0]];
        rbin <= rbin + 1'b1;
      end
    end
  end
endmodule
