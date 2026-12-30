module RefModule #(
  parameter WIDTH = 8,
  parameter DEPTH = 16
) (
  input wclk,
  input rclk,
  input wrstn,
  input rrstn,
  input winc,
  input rinc,
  input [WIDTH-1:0] wdata,
  output wfull,
  output rempty,
  output reg [WIDTH-1:0] rdata
);
  localparam AW = $clog2(DEPTH);
  localparam PW = AW + 1;
  reg [WIDTH-1:0] mem [0:DEPTH-1];
  reg [PW-1:0] wbin, wgray, rbin, rgray;
  reg [PW-1:0] wq1_rgray, wq2_rgray, rq1_wgray, rq2_wgray;
  integer i;

  function [PW-1:0] bin2gray;
    input [PW-1:0] b;
    begin
      bin2gray = b ^ (b >> 1);
    end
  endfunction

  assign wfull = (wgray == {~wq2_rgray[PW-1:PW-2], wq2_rgray[PW-3:0]});
  assign rempty = (rgray == rq2_wgray);

  always @(posedge wclk or negedge wrstn) begin
    if (!wrstn) begin
      wbin <= {PW{1'b0}};
      wgray <= {PW{1'b0}};
      wq1_rgray <= {PW{1'b0}};
      wq2_rgray <= {PW{1'b0}};
      for (i = 0; i < DEPTH; i = i + 1)
        mem[i] <= {WIDTH{1'b0}};
    end else begin
      wq1_rgray <= rgray;
      wq2_rgray <= wq1_rgray;
      if (winc && !wfull) begin
        mem[wbin[AW-1:0]] <= wdata;
        wbin  <= wbin + 1'b1;
        wgray <= bin2gray(wbin + 1'b1);
      end
    end
  end

  always @(posedge rclk or negedge rrstn) begin
    if (!rrstn) begin
      rbin <= {PW{1'b0}};
      rgray <= {PW{1'b0}};
      rq1_wgray <= {PW{1'b0}};
      rq2_wgray <= {PW{1'b0}};
      rdata <= {WIDTH{1'b0}};
    end else begin
      rq1_wgray <= wgray;
      rq2_wgray <= rq1_wgray;
      if (rinc && !rempty) begin
        rdata <= mem[rbin[AW-1:0]];
        rbin  <= rbin + 1'b1;
        rgray <= bin2gray(rbin + 1'b1);
      end
    end
  end
endmodule
