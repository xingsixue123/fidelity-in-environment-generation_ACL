`timescale 1ns/1ns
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
  if(wenc) RAM_MEM[waddr] <= wdata;
end
always @(posedge rclk) begin
  if(renc) rdata <= RAM_MEM[raddr];
end
endmodule
module tb;
  reg wclk = 0;
  reg rclk = 0;
  integer clocks = 0;
  integer errors = 0;
  reg wrstn;
  reg rrstn;
  reg winc;
  reg rinc;
  reg [7:0] wdata;
  wire wfull_ref, wfull_dut, rempty_ref, rempty_dut;
  wire [7:0] rdata_ref, rdata_dut;
  always #4 wclk = ~wclk;
  always #7 rclk = ~rclk;
  always @(negedge wclk or negedge rclk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule top_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
  wire tb_match = ({wfull_ref, rempty_ref, rdata_ref} === ({wfull_ref, rempty_ref, rdata_ref} ^ {wfull_dut, rempty_dut, rdata_dut} ^ {wfull_ref, rempty_ref, rdata_ref}));
  task step(input integer unused);
    begin
      @(posedge wclk or posedge rclk);
      #1;
      clocks = clocks + 1;
      if (!tb_match) errors = errors + 1;
    end
  endtask
  task randomize_inputs;
    begin
      winc = $urandom & 1;
      rinc = $urandom & 1;
      wdata = $urandom;
    end
  endtask
  initial begin
    wrstn = 0;
    rrstn = 0;
    randomize_inputs();
    repeat (5) step(0);
    wrstn = 1;
    rrstn = 1;
    for (integer i = 0; i < 500; i = i + 1) begin
      randomize_inputs();
      step(0);
    end
    #1 $finish;
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, clocks);
  end
endmodule
