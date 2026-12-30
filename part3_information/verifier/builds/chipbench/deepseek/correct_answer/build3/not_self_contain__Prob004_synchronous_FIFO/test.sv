`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst_n;
  reg winc;
  reg rinc;
  reg [8-1:0] wdata;
  wire wfull_ref;
  wire wfull_dut;
  wire rempty_ref;
  wire rempty_dut;
  wire [8-1:0] rdata_ref;
  wire [8-1:0] rdata_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [9:0] ref_vec = {wfull_ref, rempty_ref, rdata_ref};
  wire [9:0] dut_vec = {wfull_dut, rempty_dut, rdata_dut};

  RefModule r (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule d (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    clk = 0;
    rst_n = 0;
    winc = 0;
    rinc = 0;
    wdata = 0;
    rst_n = 0;
    #22;
    rst_n = 1;
    checking = 1;
    @(posedge clk);
    repeat (20) begin winc <= 1; rinc <= 0; wdata <= $urandom; @(posedge clk); end
    winc <= 0; repeat (3) @(posedge clk);
    repeat (20) begin winc <= 0; rinc <= 1; @(posedge clk); end
    rinc <= 0; repeat (3) @(posedge clk);

    for (i = 0; i < 1600; i = i + 1) begin
      @(posedge clk);
      winc <= ($urandom & 1);
      rinc <= ($urandom & 1);
      wdata <= $urandom;
    end
    @(posedge clk); #2; checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule

module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);
reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
always @(posedge wclk) begin
if(wenc)
RAM_MEM[waddr] <= wdata;
end
always @(posedge rclk) begin
if(renc)
rdata <= RAM_MEM[raddr];
end
endmodule
