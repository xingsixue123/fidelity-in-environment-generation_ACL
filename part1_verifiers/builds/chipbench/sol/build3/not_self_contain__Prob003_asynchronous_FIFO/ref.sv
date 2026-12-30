module RefModule #(parameter WIDTH=8, parameter DEPTH=16)(wclk,rclk,wrstn,rrstn,winc,rinc,wdata,wfull,rempty,rdata);
input wire wclk;
input wire rclk;
input wire wrstn;
input wire rrstn;
input wire winc;
input wire rinc;
input wire [WIDTH-1:0] wdata;
output wire wfull;
output wire rempty;
output reg [WIDTH-1:0] rdata;
 localparam AW=$clog2(DEPTH);reg [WIDTH-1:0] mem[0:DEPTH-1];reg [AW:0] wp,rp,wgray,rgray;reg [AW:0] rg1,rg2,wg1,wg2;assign wfull=wgray=={~rg2[AW:AW-1],rg2[AW-2:0]};assign rempty=rgray==wg2;wire [AW:0] wnext=wp+1'b1;wire [AW:0] rnext=rp+1'b1;wire [AW:0] wgnext=(wnext>>1)^wnext;wire [AW:0] rgnext=(rnext>>1)^rnext;always @(posedge wclk or negedge wrstn)if(!wrstn)begin wp<=0;wgray<=0;rg1<=0;rg2<=0;end else begin rg1<=rgray;rg2<=rg1;if(winc&&!wfull)begin mem[wp[AW-1:0]]<=wdata;wp<=wnext;wgray<=wgnext;end end always @(posedge rclk or negedge rrstn)if(!rrstn)begin rp<=0;rgray<=0;wg1<=0;wg2<=0;rdata<=0;end else begin wg1<=wgray;wg2<=wg1;if(rinc&&!rempty)begin rdata<=mem[rp[AW-1:0]];rp<=rnext;rgray<=rgnext;end end
endmodule
