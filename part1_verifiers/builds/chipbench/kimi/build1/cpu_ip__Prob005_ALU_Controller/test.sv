module tb;
    logic [1:0] ALUOp;logic [6:0] Funct7;logic [2:0] Funct3;wire [3:0] r,d;
    integer errors=0,samples=0,a,f,k;
    RefModule x(.ALUOp,.Funct7,.Funct3,.Operation(r));TopModule y(.ALUOp,.Funct7,.Funct3,.Operation(d));
    initial begin
        for(a=0;a<4;a=a+1)for(f=0;f<8;f=f+1)for(k=0;k<128;k=k+1)begin
            ALUOp=a;Funct3=f;Funct7=k;#1;samples=samples+1;if(r!==d)errors=errors+1;
        end
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
