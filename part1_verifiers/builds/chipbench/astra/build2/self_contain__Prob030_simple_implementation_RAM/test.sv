`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n = 0;
reg read_en = 0;
reg write_en = 0;
reg [7:0] read_addr = 0;
reg [7:0] write_addr = 0;
reg [3:0] write_data = 0;
wire [3:0] read_data_ref;
wire [3:0] read_data_dut;
RefModule oracle(
    .clk(clk),
    .rst_n(rst_n),
    .read_en(read_en),
    .write_en(write_en),
    .read_addr(read_addr),
    .write_addr(write_addr),
    .write_data(write_data),
    .read_data(read_data_ref)
);
TopModule dut(
    .clk(clk),
    .rst_n(rst_n),
    .read_en(read_en),
    .write_en(write_en),
    .read_addr(read_addr),
    .write_addr(write_addr),
    .write_data(write_data),
    .read_data(read_data_dut)
);

integer errors=0, samples=0;
bit checking=0, completed=0;
integer i,j,k,t;
reg [31:0] rng=32'h72a40d19;
function [31:0] rnd;
 begin rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng; end
endfunction
function [31:0] edgeval(input integer x);
 begin case(x%10)
 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;
 4:edgeval=32'h7fffffff;5:edgeval=32'haaaaaaaa;6:edgeval=32'h55555555;
 7:edgeval=31;8:edgeval=32;default:edgeval=32'hffffffe0; endcase end
endfunction
task check;
 reg bad;
 begin if(checking) begin
 bad=0; samples=samples+1;
 if (read_data_dut !== read_data_ref) begin bad=1; if(errors<8) $display("read_data: expected %h got %h at %0t", read_data_ref,read_data_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask

task tick; begin
 #2; check(); #3; clk=1; #1; check(); #4; clk=0; #1; check();
end endtask
task reset_again; begin
 // Entire reset pulse is between clock edges: catches a synchronous-only state reset.
 rst_n=0; #1; check(); rst_n=1; #1; check(); tick(); tick();
end endtask


initial begin

rst_n=1; #2; rst_n=0; #1; checking=1; check(); tick(); tick(); checking=1; check(); rst_n=1; #1; check();
read_en=1;for(i=0;i<8;i=i+1)begin read_addr=i;tick();end
for(i=0;i<16;i=i+1)for(j=0;j<8;j=j+1)begin write_en=1;read_en=1;write_addr=j;read_addr=j;write_data=i;tick();write_en=0;tick();end
for(i=0;i<800;i=i+1)begin read_en=rnd();write_en=rnd();read_addr=rnd()%8;write_addr=rnd()%8;write_data=rnd();tick();end
read_en=0;write_en=0;reset_again();read_en=1;for(i=0;i<8;i=i+1)begin read_addr=i;tick();end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
