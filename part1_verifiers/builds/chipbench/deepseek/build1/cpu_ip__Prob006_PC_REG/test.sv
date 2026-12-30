`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,flush,branch_flag_i; reg [5:0] stall; reg [31:0] new_pc,branch_target_address_i;
    wire [31:0] pc_r,pc_d; wire ce_r,ce_d;
    wire [32:0] all_r={pc_r,ce_r}, all_d={pc_d,ce_d};
    RefModule r(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),
        .branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_r),.ce(ce_r));
    TopModule d(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),
        .branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_d),.ce(ce_d));
    integer errors=0,samples=0,i;
    task check; begin
        samples=samples+1;
        if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b stall=%b flush=%b br=%b ref=%b dut=%b",$time,rst,stall,flush,branch_flag_i,all_r,all_d); end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst=1;stall=0;flush=0;new_pc=0;branch_flag_i=0;branch_target_address_i=0;
        @(negedge clk); @(negedge clk);
        @(negedge clk); rst=0;
        repeat(20) @(negedge clk);
        // stall
        @(negedge clk); stall=6'b000001;
        repeat(4) @(negedge clk);
        @(negedge clk); stall=0;
        // branch
        @(negedge clk); branch_flag_i=1; branch_target_address_i=32'h1000;
        @(negedge clk); branch_flag_i=0;
        repeat(5) @(negedge clk);
        // flush
        @(negedge clk); flush=1; new_pc=32'h2000;
        @(negedge clk); flush=0;
        repeat(5) @(negedge clk);
        // flush + stall
        @(negedge clk); flush=1; new_pc=32'h3000; stall=6'b000001;
        @(negedge clk); flush=0; stall=0;
        repeat(20) begin
            @(negedge clk);
            rst=($urandom%20==0); stall=$urandom; flush=($urandom%5==0);
            new_pc=$urandom; branch_flag_i=($urandom%4==0); branch_target_address_i=$urandom;
        end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
