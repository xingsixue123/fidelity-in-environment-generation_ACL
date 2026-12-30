`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [8:0] pc; reg [31:0] imm,alu; reg js,br;
    wire [31:0] pi_r,pf_r,bp_r,pi_d,pf_d,bp_d; wire ps_r,ps_d;
    integer errors=0,samples=0,i;
    RefModule r(.Cur_PC(pc),.Imm(imm),.JalrSel(js),.Branch(br),.AluResult(alu),.PC_Imm(pi_r),.PC_Four(pf_r),.BrPC(bp_r),.PcSel(ps_r));
    TopModule d(.Cur_PC(pc),.Imm(imm),.JalrSel(js),.Branch(br),.AluResult(alu),.PC_Imm(pi_d),.PC_Four(pf_d),.BrPC(bp_d),.PcSel(ps_d));
    task chk; reg [96:0] rr,dd; begin
        rr={pi_r,pf_r,bp_r,ps_r}; dd={pi_d,pf_d,bp_d,ps_d}; samples=samples+1;
        if(rr !== (rr ^ dd ^ rr)) begin if(errors==0) $display("First mismatch at %0t",$time); errors=errors+1; end
    end endtask
    initial begin
        pc=0;imm=0;alu=0;js=0;br=0; @(negedge clk);
        for(i=0;i<500;i=i+1) begin
            pc=$urandom; imm=$urandom; alu=$urandom; js=$urandom&1; br=$urandom&1;
            #1; chk; @(negedge clk);
        end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
