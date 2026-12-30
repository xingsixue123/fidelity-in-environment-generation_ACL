`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst, signed_div_i, start_i, annul_i;
    reg [31:0] opdata1_i, opdata2_i;
    wire [63:0] result_r, result_d;
    wire ready_r, ready_d;
    integer errors=0, samples=0, i, j;
    reg [31:0] p1 [0:11];
    reg [31:0] p2 [0:11];
    reg [0:11] sgn;
    RefModule refmod(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),
        .start_i(start_i),.annul_i(annul_i),.result_o(result_r),.ready_o(ready_r));
    TopModule dut(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),
        .start_i(start_i),.annul_i(annul_i),.result_o(result_d),.ready_o(ready_d));
    task check; begin
        samples=samples+1;
        if({result_d,ready_d}!=={result_r,ready_r}) begin
            if(errors<5) $display("MISMATCH at %0t: s=%b a=%h b=%h st=%b an=%b ref=%h/%b dut=%h/%b",$time,signed_div_i,opdata1_i,opdata2_i,start_i,annul_i,result_r,ready_r,result_d,ready_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        p1[0]=100; p2[0]=7;    sgn[0]=0;
        p1[1]=255; p2[1]=15;   sgn[1]=0;
        p1[2]=1;   p2[2]=1;    sgn[2]=0;
        p1[3]=0;   p2[3]=5;    sgn[3]=0;
        p1[4]=5;   p2[4]=0;    sgn[4]=0;
        p1[5]=0;   p2[5]=0;    sgn[5]=0;
        p1[6]=32'hffffff9c; p2[6]=7; sgn[6]=1;
        p1[7]=100; p2[7]=32'hfffffff9; sgn[7]=1;
        p1[8]=32'hffffff9c; p2[8]=32'hfffffff9; sgn[8]=1;
        p1[9]=32'hffffffff; p2[9]=1; sgn[9]=1;
        p1[10]=32'h12345678; p2[10]=32'h87654321; sgn[10]=1;
        p1[11]=32'h0000fff0; p2[11]=3; sgn[11]=0;
        rst=1; signed_div_i=0; start_i=0; annul_i=0; opdata1_i=0; opdata2_i=0;
        repeat(3) @(negedge clk);
        @(negedge clk); rst=0;
        for(i=0;i<12;i=i+1) begin
            @(negedge clk);
            signed_div_i=sgn[i]; opdata1_i=p1[i]; opdata2_i=p2[i]; start_i=1; annul_i=0;
            repeat(42) @(negedge clk);
            start_i=0;
            repeat(3) @(negedge clk);
        end
        // annul during a calculation
        @(negedge clk); signed_div_i=0; opdata1_i=255; opdata2_i=3; start_i=1; annul_i=0;
        repeat(6) @(negedge clk); annul_i=1;
        @(negedge clk); annul_i=0; start_i=0;
        repeat(5) @(negedge clk);
        // drop start before the result is due; the result must be discarded
        @(negedge clk); start_i=1; opdata1_i=200; opdata2_i=9;
        repeat(10) @(negedge clk); start_i=0;
        repeat(40) @(negedge clk);
        @(negedge clk); rst=1; #1; check;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
