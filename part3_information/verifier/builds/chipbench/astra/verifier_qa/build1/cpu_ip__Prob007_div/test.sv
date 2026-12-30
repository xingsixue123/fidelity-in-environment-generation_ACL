`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst=0;
  reg signed_div_i=0;
  reg [31:0] opdata1_i=0;
  reg [31:0] opdata2_i=0;
  reg start_i=0;
  reg annul_i=0;
  wire [63:0] result_o_ref;
  wire [63:0] result_o_dut;
  wire ready_o_ref;
  wire ready_o_dut;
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

task launch(input [31:0] a,b,input s);
 begin tick; opdata1_i=a; opdata2_i=b; signed_div_i=s; start_i=1; annul_i=0; end
endtask
task retire;
 begin tick; start_i=0; repeat(2) tick; end
endtask

  RefModule ref_inst(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
  TopModule dut_inst(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(result_o_ref, result_o_dut, 64) ||
          !same(ready_o_ref, ready_o_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check; end

  task tick; begin @(negedge clk); #2; end endtask

  initial begin

    rst=0; #2; rst=1; #21; rst=0;

launch(100,7,0); repeat(38) tick; retire;
launch(-100,7,1); repeat(38) tick; retire;
launch(100,-7,1); repeat(38) tick; retire;
launch(-100,-7,1); repeat(38) tick; retire;
launch(32'h80000000,32'hffffffff,1); repeat(38) tick; retire;
launch(32'hffffffff,1,0); repeat(38) tick; retire;
launch(0,15,0); repeat(38) tick; retire;
launch(77,0,1); repeat(7) tick; retire;
launch(32'hdeadbeef,13,0); repeat(10) tick; annul_i=1; tick; annul_i=0; start_i=0; repeat(2) tick;
for(i=0;i<100;i=i+1) begin
 launch(rng(),rng()|1,rng());
 for(j=0;j<34;j=j+1) begin
   tick;
   opdata1_i=rng(); opdata2_i=rng(); signed_div_i=rng();
   start_i=(j<31)?rng():((i%3)!=0);
 end
 repeat(4) tick; retire;
end

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
