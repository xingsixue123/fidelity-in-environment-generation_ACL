module tb;
    wire rread,dread;wire [15:0] raddr,daddr,rnum,dnum,rout,dout;tri [15:0] rdata,ddata;
    logic inputReady=0,reset_n=0,clk=0;logic [15:0] rm[0:65535];logic [15:0] dm[0:65535];logic [15:0] input_value;
    integer errors=0,samples=0,i,cycles;always #5 clk=~clk;
    RefModule r(.readM(rread),.address(raddr),.data(rdata),.inputReady,.reset_n,.clk,.num_inst(rnum),.output_port(rout));
    TopModule d(.readM(dread),.address(daddr),.data(ddata),.inputReady,.reset_n,.clk,.num_inst(dnum),.output_port(dout));
    wire r_rwd=!rread&&rm[raddr][15:12]==15&&rm[raddr][5:0]==27;
    wire d_rwd=!dread&&dm[daddr][15:12]==15&&dm[daddr][5:0]==27;
    assign rdata=(inputReady&&rread)?rm[raddr]:(inputReady&&r_rwd)?input_value:16'bz;
    assign ddata=(inputReady&&dread)?dm[daddr]:(inputReady&&d_rwd)?input_value:16'bz;
    function [15:0] ri(input [1:0] rs,rt,rd,input [5:0] fn);ri={4'hf,rs,rt,rd,fn};endfunction
    function [15:0] ii(input [3:0] op,input [1:0] rs,rt,input [7:0] imm);ii={op,rs,rt,imm};endfunction
    task check;begin #1;samples=samples+1;if({rread,raddr,rnum,rout}!=={dread,daddr,dnum,dout})errors=errors+1;if(rdata!==ddata)errors=errors+1;end endtask
    always @(posedge clk)begin
        if(inputReady&&!rread&&!r_rwd&&rdata!==16'bz)rm[raddr]<=rdata;
        if(inputReady&&!dread&&!d_rwd&&ddata!==16'bz)dm[daddr]<=ddata;
    end
    initial begin
        for(i=0;i<65536;i=i+1)begin rm[i]=ii(4,0,0,0);dm[i]=ii(4,0,0,0);end
        rm[0]=ii(6,0,1,0);rm[1]=ii(5,1,1,20);rm[2]=ii(4,0,2,7);rm[3]=ri(1,2,3,0);rm[4]=ii(8,1,3,0);rm[5]=ii(7,1,2,0);
        rm[6]=ri(2,0,0,28);rm[7]=ri(0,0,3,27);rm[8]=ri(3,0,0,28);rm[9]=ii(1,2,2,2);rm[10]=ii(4,0,0,99);
        rm[11]=ii(0,2,2,2);rm[12]=ii(2,2,0,2);rm[13]=ii(4,0,0,99);rm[14]=ii(3,2,0,2);rm[15]=ii(9,0,0,17);rm[16]=ii(4,0,0,99);
        rm[17]=ii(10,0,0,19);rm[18]=ii(4,0,0,99);rm[19]=ii(6,0,1,0);rm[20]=ii(5,1,1,23);rm[21]=ri(1,0,2,26);
        rm[22]=ii(4,0,0,99);rm[23]=ii(4,2,2,3);rm[24]=ri(2,0,0,25);rm[25]=ri(0,0,0,4);rm[26]=ri(0,0,1,5);
        rm[27]=ri(2,0,1,6);rm[28]=ri(1,0,1,7);rm[29]=ri(1,2,3,2);rm[30]=ri(1,2,3,3);rm[31]=ri(0,0,0,30);rm[32]=ri(0,0,0,31);rm[33]=ri(0,0,0,29);
        for(i=0;i<=33;i=i+1)dm[i]=rm[i];input_value=16'h55aa;
        #2;check();@(negedge clk);reset_n=1;
        for(cycles=0;cycles<900;cycles=cycles+1)begin @(negedge clk);inputReady=($urandom%3)!=0;input_value=$urandom;check();@(posedge clk);check();end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
