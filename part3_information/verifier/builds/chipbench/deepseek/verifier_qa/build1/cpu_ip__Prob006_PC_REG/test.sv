`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst; reg [5:0] stall; reg flush; reg [31:0] new_pc; reg bf; reg [31:0] bta;
    wire [31:0] pr,pd; wire cr,cd; integer errors=0,samples=0,i;
    initial begin rst=1; stall=0; flush=0; new_pc=0; bf=0; bta=0; end
    RefModule r(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(bf),.branch_target_address_i(bta),.pc(pr),.ce(cr));
    TopModule d(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_flag_i(bf),.branch_target_address_i(bta),.pc(pd),.ce(cd));
    task chk; begin
        samples=samples+1;
        if(cr !== (cr ^ cd ^ cr)) begin if(errors==0) $display("ce mismatch at %0t ref=%b dut=%b",$time,cr,cd); errors=errors+1; end
        if(cr === 1'b1) begin
            if(pr !== (pr ^ pd ^ pr)) begin if(errors==0) $display("pc mismatch at %0t ref=%h dut=%h",$time,pr,pd); errors=errors+1; end
        end
    end endtask
    initial begin
        repeat(3) @(negedge clk);
        rst=0;
        for(i=0;i<500;i=i+1) begin
            @(negedge clk);
            stall=$urandom; flush=($urandom%4)==0; bf=($urandom%3)==0;
            new_pc=$urandom; bta=$urandom;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
