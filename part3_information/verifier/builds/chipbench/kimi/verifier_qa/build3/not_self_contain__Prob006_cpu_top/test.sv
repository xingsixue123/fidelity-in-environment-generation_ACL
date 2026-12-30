`timescale 1ns/1ps
module tb;
    reg clk=0,reset_n=0,inputReady=0;
    wire rrm,drm;wire[15:0]ra,da,rni,dni;wire[15:0]rop,dop;
    tri[15:0]data;
    reg[15:0]memory[0:65535];
    wire[15:0]memory_data=memory[rrm?ra:da];
    assign data=(inputReady&&(rrm||drm))?memory_data:16'bz;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.readM(rrm),.address(ra),.data(data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(rni),.output_port(rop));
    TopModule d(.readM(drm),.address(da),.data(data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(dni),.output_port(dop));
    always @(posedge clk or negedge clk or negedge reset_n)begin
        #1;samples=samples+1;
        if({rrm,ra,rni}!==({rrm,ra,rni}^{drm,da,dni}^{rrm,ra,rni}))errors=errors+1;
        if(rop!==dop)errors=errors+1;
    end
    initial begin
        for(i=0;i<65536;i=i+1)memory[i]=16'h900c;
        memory[0]=16'h4005;
        memory[1]=16'h4103;
        memory[2]=16'h6212;
        memory[3]=16'h5bf0;
        memory[4]=16'hf180;
        memory[5]=16'hfd01;
        memory[6]=16'hf243;
        memory[7]=16'hf41c;
        memory[8]=16'h1502;
        memory[9]=16'h4063;
        memory[10]=16'h900c;
        memory[11]=16'h4064;
        memory[12]=16'hf01c;
        memory[13]=16'h900c;
        #3;reset_n=0;#8;reset_n=1;
        for(i=0;i<3000;i=i+1)begin
            @(negedge clk);inputReady=$urandom_range(0,3)!=0;
            if(i==700)begin reset_n=0;inputReady=0;end
            if(i==703)reset_n=1;
        end
        #2 $finish;
    end
    initial begin #80000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
