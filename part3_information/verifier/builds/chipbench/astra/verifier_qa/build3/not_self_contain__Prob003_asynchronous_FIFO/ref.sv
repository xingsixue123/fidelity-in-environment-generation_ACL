module RefModule #(parameter WIDTH=8, parameter DEPTH=16)(
    input wire wclk,
    input wire rclk,
    input wire wrstn,
    input wire rrstn,
    input wire winc,
    input wire rinc,
    input wire [WIDTH-1:0] wdata,
    output logic wfull,
    output logic rempty,
    output logic [WIDTH-1:0] rdata
);
localparam AW=$clog2(DEPTH);
reg [AW:0] wp,rp,wgray,rgray,rq1,rq2,wq1,wq2;
assign rempty=((rp^(rp>>1))==wq2);
assign wfull=((wp^(wp>>1))=={~rq2[AW:AW-1],rq2[AW-2:0]});
always @(posedge wclk or negedge wrstn)
 if(!wrstn) begin wp<=0;wgray<=0;rq1<=0;rq2<=0;end
 else begin
  if(winc && !wfull) wp<=wp+1'b1;
  wgray<=wp^(wp>>1);rq1<=rgray;rq2<=rq1;
 end
always @(posedge rclk or negedge rrstn)
 if(!rrstn) begin rp<=0;rgray<=0;wq1<=0;wq2<=0;end
 else begin
  if(rinc && !rempty) rp<=rp+1'b1;
  rgray<=rp^(rp>>1);wq1<=wgray;wq2<=wq1;
 end
dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) storage(
 .wclk(wclk),.wenc(winc && !wfull),.waddr(wp[AW-1:0]),.wdata(wdata),
 .rclk(rclk),.renc(rinc && !rempty),.raddr(rp[AW-1:0]),.rdata(rdata));
endmodule

// Shared provided storage primitive; candidates must not redefine this module.
module dual_port_RAM #(parameter DEPTH=16, parameter WIDTH=8)(
 input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
