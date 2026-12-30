module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16) (
  input clk, rst_n, winc, rinc,
  input [WIDTH-1:0] wdata,
  output wfull, rempty,
  output reg [WIDTH-1:0] rdata
);
  localparam AW = $clog2(DEPTH);
  reg [AW:0] wptr, rptr;
  reg [WIDTH-1:0] mem [0:DEPTH-1];
  assign wfull  = (wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]);
  assign rempty = (wptr == rptr);
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wptr <= 0; rptr <= 0;
    end else begin
      if (winc && !wfull) begin
        mem[wptr[AW-1:0]] <= wdata;
        wptr <= wptr + 1'b1;
      end
      if (rinc && !rempty) begin
        rdata <= mem[rptr[AW-1:0]];
        rptr <= rptr + 1'b1;
      end
    end
  end
endmodule
