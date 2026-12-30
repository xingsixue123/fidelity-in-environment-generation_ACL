`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [6:0] Opcode;
    wire a_src_r,a_src_d,mt_r_r,mt_r_d,rw_r,rw_d,mr_r,mr_d,mw_r,mw_d,br_r,br_d,js_r,js_d;
    wire [1:0] au_r,au_d,rws_r,rws_d;
    integer errors=0,samples=0,i;
    RefModule r(.Opcode(Opcode),.ALUSrc(a_src_r),.MemtoReg(mt_r_r),.RegWrite(rw_r),.MemRead(mr_r),.MemWrite(mw_r),.ALUOp(au_r),.Branch(br_r),.JalrSel(js_r),.RWSel(rws_r));
    TopModule d(.Opcode(Opcode),.ALUSrc(a_src_d),.MemtoReg(mt_r_d),.RegWrite(rw_d),.MemRead(mr_d),.MemWrite(mw_d),.ALUOp(au_d),.Branch(br_d),.JalrSel(js_d),.RWSel(rws_d));
    task chk; reg [12:0] rr,dd; begin
        rr={a_src_r,mt_r_r,rw_r,mr_r,mw_r,au_r,br_r,js_r,rws_r};
        dd={a_src_d,mt_r_d,rw_d,mr_d,mw_d,au_d,br_d,js_d,rws_d};
        samples=samples+1;
        if(rr !== (rr ^ dd ^ rr)) begin
            if(errors==0) $display("First mismatch at %0t ref=%b dut=%b",$time,rr,dd);
            errors=errors+1;
        end
    end endtask
    initial begin
        Opcode=0;
        @(negedge clk);
        for(i=0;i<32;i=i+1) begin Opcode=i; #1; chk; @(negedge clk); end
        for(i=0;i<512;i=i+1) begin Opcode=$urandom; #1; chk; @(negedge clk); end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
