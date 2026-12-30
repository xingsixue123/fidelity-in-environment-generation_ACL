module RefModule #(parameter WIDTH=8,DEPTH=16)(input wclk,rclk,wrstn,rrstn,winc,rinc,
 input[WIDTH-1:0]wdata,output wfull,rempty,output reg[WIDTH-1:0]rdata);
localparam AW=$clog2(DEPTH);reg[AW:0]wbin,rbin,wptr,rptr,rq1,rq2,wq1,wq2;reg[WIDTH-1:0]mem[0:DEPTH-1];
wire[AW:0]wgray=wbin^(wbin>>1),rgray=rbin^(rbin>>1);
assign wfull=(wgray=={~rq2[AW:AW-1],rq2[AW-2:0]});assign rempty=(rgray==wq2);
always @(posedge wclk or negedge wrstn)if(!wrstn)begin wbin<=0;wptr<=0;rq1<=0;rq2<=0;end else begin
 if(winc&&!wfull)begin mem[wbin[AW-1:0]]<=wdata;wbin<=wbin+1'b1;end wptr<=wgray;rq1<=rptr;rq2<=rq1;end
always @(posedge rclk or negedge rrstn)if(!rrstn)begin rbin<=0;rptr<=0;wq1<=0;wq2<=0;end else begin
 if(rinc&&!rempty)begin rdata<=mem[rbin[AW-1:0]];rbin<=rbin+1'b1;end rptr<=rgray;wq1<=wptr;wq2<=wq1;end
endmodule
