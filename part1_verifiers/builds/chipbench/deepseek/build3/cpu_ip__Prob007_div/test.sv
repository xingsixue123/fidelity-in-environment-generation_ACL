`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,signed_div_i,start_i,annul_i; reg [31:0] opdata1_i,opdata2_i;
    wire [63:0] r1,r2; wire rd1,rd2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(r1),.ready_o(rd1));
    TopModule d(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(r2),.ready_o(rd2));
    always @(posedge clk) begin #1; samples=samples+1; if({r1,rd1}!=={r2,rd2}) begin errors=errors+1; if(errors<8) $display("bad t=%0t ref=%h/%b dut=%h/%b",$time,r1,rd1,r2,rd2); end end
    task run_div(input sd, input [31:0] a, input [31:0] b, input integer hold);
        begin
            @(negedge clk); signed_div_i=sd; opdata1_i=a; opdata2_i=b; start_i=1; annul_i=0;
            repeat(hold) @(negedge clk);
        end
    endtask
    initial begin
        rst=1; signed_div_i=0; start_i=0; annul_i=0; opdata1_i=0; opdata2_i=0;
        repeat(3) @(negedge clk); rst=0;
        run_div(0,100,7,38); @(negedge clk); start_i=0; repeat(3) @(negedge clk);
        run_div(1,32'hffff_fff9,32'd2,38); @(negedge clk); start_i=0; repeat(3) @(negedge clk);
        run_div(1,32'd100,32'hffff_fffa,38); @(negedge clk); start_i=0; repeat(3) @(negedge clk);
        run_div(0,32'hdead_beef,32'd0,6); @(negedge clk); start_i=0; repeat(3) @(negedge clk);
        run_div(0,32'h1234_5678,32'd13,10); @(negedge clk); annul_i=1; repeat(2) @(negedge clk); annul_i=0; start_i=0; repeat(4) @(negedge clk);
        run_div(0,32'd77,32'd9,7); @(negedge clk); start_i=0; repeat(40) @(negedge clk);
        for(i=0;i<3;i=i+1) begin
            @(negedge clk); signed_div_i=$urandom; opdata1_i=$urandom; opdata2_i=$urandom; start_i=1; annul_i=0;
            repeat(38) @(negedge clk); @(negedge clk); start_i=0; repeat(4) @(negedge clk);
        end
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
