`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, valid_a, data_a;
    wire ready_a_r, valid_b_r, ready_a_d, valid_b_d;
    wire [5:0] data_b_r, data_b_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),
        .ready_a(ready_a_r),.valid_b(valid_b_r),.data_b(data_b_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.valid_a(valid_a),.data_a(data_a),
        .ready_a(ready_a_d),.valid_b(valid_b_d),.data_b(data_b_d));
    task check; begin
        samples=samples+1;
        if({ready_a_d,valid_b_d,data_b_d}!=={ready_a_r,valid_b_r,data_b_r}) begin
            if(errors<5) $display("MISMATCH at %0t: va=%b da=%b ref=%b/%b/%b dut=%b/%b/%b",$time,valid_a,data_a,
                ready_a_r,valid_b_r,data_b_r,ready_a_d,valid_b_d,data_b_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; valid_a=0; data_a=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<2000;i=i+1) begin
            @(negedge clk);
            valid_a=($urandom%3)!=0;
            data_a=$urandom;
        end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
