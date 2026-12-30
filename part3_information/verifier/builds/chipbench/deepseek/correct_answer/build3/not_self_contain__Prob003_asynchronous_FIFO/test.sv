`timescale 1ns/1ps
module tb;
  reg wclk = 0;
  always #5 wclk = ~wclk;
  reg rclk = 0;
  always #7 rclk = ~rclk;

  reg wrstn;
  reg rrstn;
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

  RefModule r (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule d (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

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

  always @(posedge wclk) begin #1; check; end
  always @(posedge rclk) begin #1; check; end

  reg run = 0;
  always @(posedge wclk) if (run) begin winc <= ($urandom & 1); wdata <= $urandom; end
  always @(posedge rclk) if (run) begin rinc <= ($urandom & 1); end
  initial begin
    winc = 0; rinc = 0; wdata = 0; wrstn = 0; rrstn = 0;
    #22; wrstn = 1; rrstn = 1; checking = 1;
    @(negedge wclk);
    repeat (25) begin winc = 1; rinc = 0; wdata = $urandom; @(posedge wclk); @(negedge wclk); end
    winc = 0;
    repeat (25) begin winc = 0; rinc = 1; @(posedge rclk); @(negedge rclk); end
    rinc = 0;
    run = 1;
    repeat (300) @(posedge wclk);
    run = 0;
    @(negedge wclk); wrstn = 0; rrstn = 0; #1; check; #2; wrstn = 1; rrstn = 1;
    repeat (20) @(posedge wclk);
    checking = 0; $finish;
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
