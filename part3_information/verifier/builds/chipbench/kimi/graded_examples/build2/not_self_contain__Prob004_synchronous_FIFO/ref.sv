module RefModule #(parameter WIDTH=8,DEPTH=16)(input clk,rst_n,winc,rinc,input[WIDTH-1:0]wdata,
 output wfull,rempty,output reg[WIDTH-1:0]rdata);
localparam AW=$clog2(DEPTH);reg[AW:0]wptr,rptr;reg[WIDTH-1:0]mem[0:DEPTH-1];
wire[AW:0]used=wptr-rptr;assign wfull=(used==DEPTH);assign rempty=(used==0);
always @(posedge clk or negedge rst_n)if(!rst_n)begin wptr<=0;rptr<=0;end else begin
 if(winc&&!wfull)begin mem[wptr[AW-1:0]]<=wdata;wptr<=wptr+1'b1;end
 if(rinc&&!rempty)begin rdata<=mem[rptr[AW-1:0]];rptr<=rptr+1'b1;end end
endmodule
