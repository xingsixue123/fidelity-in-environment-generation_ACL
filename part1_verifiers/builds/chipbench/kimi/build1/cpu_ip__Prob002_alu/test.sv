module tb;
    logic [31:0] SrcA, SrcB; logic [3:0] Operation;
    wire [31:0] r, d; integer errors=0, samples=0, op, k;
    RefModule r0(.SrcA,.SrcB,.Operation,.ALUResult(r));
    TopModule d0(.SrcA,.SrcB,.Operation,.ALUResult(d));
    task check; begin #1; samples=samples+1; if(r!==d) errors=errors+1; end endtask
    initial begin
        for(op=0;op<16;op=op+1) begin
            Operation=op;
            for(k=0;k<80;k=k+1) begin SrcA=$urandom; SrcB=$urandom; check(); end
            SrcA=32'h80000000; SrcB=32'hffffffff; check();
            SrcA=0; SrcB=0; check(); SrcA=32'hffffffff; SrcB=32'd31; check();
        end
        Operation=4'hb; SrcA=$urandom; SrcB=$urandom; check();
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
