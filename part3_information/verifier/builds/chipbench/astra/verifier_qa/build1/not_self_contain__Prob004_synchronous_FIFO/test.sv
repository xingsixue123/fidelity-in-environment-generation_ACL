`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg winc=0;
  reg rinc=0;
  reg [7:0] wdata=0;
  wire wfull_ref;
  wire wfull_dut;
  wire rempty_ref;
  wire rempty_dut;
  wire [7:0] rdata_ref;
  wire [7:0] rdata_dut;
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

wire full4_ref,empty4_ref,full4_dut,empty4_dut,full32_ref,empty32_ref,full32_dut,empty32_dut;
wire [7:0] data4_ref,data4_dut,data32_ref,data32_dut;
RefModule #(.WIDTH(8),.DEPTH(4)) ref4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full4_ref),.rempty(empty4_ref),.rdata(data4_ref));
TopModule #(.WIDTH(8),.DEPTH(4)) dut4(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full4_dut),.rempty(empty4_dut),.rdata(data4_dut));
RefModule #(.WIDTH(8),.DEPTH(32)) ref32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full32_ref),.rempty(empty32_ref),.rdata(data32_ref));
TopModule #(.WIDTH(8),.DEPTH(32)) dut32(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full32_dut),.rempty(empty32_dut),.rdata(data32_dut));

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(wfull_ref, wfull_dut, 1) ||
          !same(rempty_ref, rempty_dut, 1) ||
          !same(rdata_ref, rdata_dut, 8)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
if(!same({full4_ref,empty4_ref,data4_ref},{full4_dut,empty4_dut,data4_dut},10) ||
   !same({full32_ref,empty32_ref,data32_ref},{full32_dut,empty32_dut,data32_dut},10)) begin
 errors=errors+1; if(errors<=8) $display("Parameterized FIFO mismatch at %0t", $time);
end

    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check; end
  always @(negedge rst_n) begin #1; check; end

  task tick; begin @(negedge clk); #2; end endtask

  initial begin

    rst_n=1; #2; rst_n=0; #21; rst_n=1;

rinc=1; repeat(8) tick;
winc=1; repeat(6) begin tick; wdata=rng(); end
rinc=0; repeat(45) begin tick; wdata=rng(); end
rinc=1; repeat(8) begin tick; wdata=rng(); end
winc=0; repeat(45) tick;
for(i=0;i<12;i=i+1) begin
 winc=1; rinc=0; repeat(40) begin tick; wdata=rng(); end
 winc=0; rinc=1; repeat(40) tick;
end
repeat(3500) begin tick; winc=rng(); rinc=rng(); wdata=rng(); end
tick; winc=0; rinc=0;
tick; #1; rst_n=0; #6; rst_n=1;

winc=1; repeat(40) begin tick; wdata=rng(); end
winc=0; rinc=1; repeat(40) tick;

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
