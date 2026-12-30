`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,pass_request; wire [7:0] clk_r,clk_d; wire red_r,yellow_r,green_r,red_d,yellow_d,green_d;
    wire [10:0] all_r={clk_r,red_r,yellow_r,green_r}, all_d={clk_d,red_d,yellow_d,green_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clk_r),.red(red_r),.yellow(yellow_r),.green(green_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clk_d),.red(red_d),.yellow(yellow_d),.green(green_d));
    integer errors=0,samples=0,i; reg check_on=0; reg seen1=0, seen2=0;
    // The prompt contains both an explicit 10/60/5 countdown description and a
    // note about a two-register lag at the terminal count.  Both interpretations
    // agree while the countdown is >= 3, so exact comparison is made there; we
    // additionally require that the candidate really counts through 1 and 2.
    task check; begin
        samples=samples+1;
        if (check_on) begin
            if (clk_d == 8'd1) seen1 = 1;
            if (clk_d == 8'd2) seen2 = 1;
            if ((red_d + yellow_d + green_d) > 1) begin
                errors=errors+1;
                if(errors<=20) $display("MISMATCH t=%0t multiple lights ref=%b dut=%b",$time,all_r,all_d);
            end
            if (clk_r >= 8'd3) begin
                if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b pr=%b ref=%b dut=%b",$time,rst_n,pass_request,all_r,all_d); end
            end
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;pass_request=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1; check_on=1;
        repeat(12) @(negedge clk);
        repeat(70) @(negedge clk);
        @(negedge clk); pass_request=1;
        @(negedge clk); pass_request=0;
        repeat(70) @(negedge clk);
        for(i=0;i<20;i=i+1) begin @(negedge clk); pass_request=$urandom; end
        @(negedge clk); pass_request=0;
        repeat(200) @(negedge clk);
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<500;i=i+1) begin @(negedge clk); pass_request=($urandom%5==0); if(i%150==0) rst_n=($urandom%10==0); end
        @(negedge clk);
        if (!seen1 || !seen2) begin
            errors=errors+1;
            $display("MISMATCH: clock did not count through 1 and 2");
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
