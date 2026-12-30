`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,signed_div_i,start_i,annul_i; reg [31:0] opdata1_i,opdata2_i;
    wire [63:0] result_r,result_d; wire ready_r,ready_d;
    wire [64:0] all_r={result_r,ready_r}, all_d={result_d,ready_d};
    RefModule r(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),
        .start_i(start_i),.annul_i(annul_i),.result_o(result_r),.ready_o(ready_r));
    TopModule d(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),
        .start_i(start_i),.annul_i(annul_i),.result_o(result_d),.ready_o(ready_d));
    integer errors=0,samples=0,i,k;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b start=%b annul=%b a=%h b=%h sd=%b ref=%b dut=%b",$time,rst,start_i,annul_i,opdata1_i,opdata2_i,signed_div_i,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    task run_op(input [31:0] a, input [31:0] b, input sd, input integer hold);
        begin
            @(negedge clk); opdata1_i=a; opdata2_i=b; signed_div_i=sd; annul_i=0; start_i=1;
            repeat(hold) @(negedge clk);
            start_i=0;
            repeat(5) @(negedge clk);
        end
    endtask
    initial begin
        rst=1;signed_div_i=0;start_i=0;annul_i=0;opdata1_i=0;opdata2_i=0;
        repeat(3) @(negedge clk);
        @(negedge clk); rst=0;
        run_op(32'd100,32'd7,0,40);
        run_op(32'd100,32'd7,0,40);
        run_op(32'hffffffff,32'd2,0,40);       // unsigned max / 2
        run_op(32'hffffffff,32'd3,0,40);
        run_op(32'd100,32'd0,0,10);            // divide by zero
        run_op(32'd0,32'd5,0,40);
        run_op(-32'sd20,32'sd3,1,40);          // signed
        run_op(32'sd20,-32'sd3,1,40);
        run_op(-32'sd20,-32'sd3,1,40);
        run_op(-32'sd2147483648,32'sd2,1,40);  // overflow edge
        run_op(32'd123456,32'd97,0,40);
        // deassert start just before result edge: should discard
        @(negedge clk); opdata1_i=32'd55; opdata2_i=32'd4; signed_div_i=0; annul_i=0; start_i=1;
        repeat(33) @(negedge clk);            // edge sampling is first posedge after assertion
        start_i=0;
        repeat(6) @(negedge clk);
        // annul mid-calculation
        @(negedge clk); opdata1_i=32'd77; opdata2_i=32'd6; signed_div_i=0; start_i=1; annul_i=0;
        repeat(5) @(negedge clk);
        start_i=0; annul_i=1;
        @(negedge clk); annul_i=0;
        repeat(40) @(negedge clk);
        // random operations
        for(k=0;k<12;k=k+1) begin
            @(negedge clk); opdata1_i=$urandom; opdata2_i=$urandom; signed_div_i=$urandom; annul_i=0; start_i=1;
            repeat(40) @(negedge clk);
            start_i=0;
            repeat(3) @(negedge clk);
        end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
