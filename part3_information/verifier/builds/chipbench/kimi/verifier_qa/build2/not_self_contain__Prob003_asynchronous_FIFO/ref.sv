module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input[$clog2(DEPTH)-1:0]waddr,input[WIDTH-1:0]wdata,
 input rclk,renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];endmodule
module RefModule #(parameter WIDTH=8,DEPTH=16)(input wclk,rclk,wrstn,rrstn,winc,rinc,input[WIDTH-1:0]wdata,
 output wfull,rempty,output[WIDTH-1:0]rdata);
localparam AW=$clog2(DEPTH);reg[AW:0]wbin,rbin,wgray,rgray;reg[AW:0]rq1_wgray,rq2_wgray,wq1_rgray,wq2_rgray;
wire write_accept=winc&&!wfull,read_accept=rinc&&!rempty;
function[AW:0]gray_to_bin;input[AW:0]g;integer j;begin gray_to_bin[AW]=g[AW];for(j=AW-1;j>=0;j=j-1)gray_to_bin[j]=gray_to_bin[j+1]^g[j];end endfunction
wire[AW:0]sync_rbin=gray_to_bin(wq2_rgray),sync_wbin=gray_to_bin(rq2_wgray);
assign wfull=(wbin[AW]!=sync_rbin[AW])&&(wbin[AW-1:0]==sync_rbin[AW-1:0]);
assign rempty=(rbin==sync_wbin);
always @(posedge wclk or negedge wrstn)begin
 if(!wrstn)begin wbin<=0;wgray<=0;wq1_rgray<=0;wq2_rgray<=0;end else begin
  wq1_rgray<=rgray;wq2_rgray<=wq1_rgray;wgray<=(wbin>>1)^wbin;if(write_accept)wbin<=wbin+1;
 end end
always @(posedge rclk or negedge rrstn)begin
 if(!rrstn)begin rbin<=0;rgray<=0;rq1_wgray<=0;rq2_wgray<=0;end else begin
  rq1_wgray<=wgray;rq2_wgray<=rq1_wgray;rgray<=(rbin>>1)^rbin;if(read_accept)rbin<=rbin+1;
 end end
dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH))ram(.wclk,.wenc(write_accept),.waddr(wbin[AW-1:0]),.wdata,.rclk,.renc(read_accept),.raddr(rbin[AW-1:0]),.rdata);
endmodule
