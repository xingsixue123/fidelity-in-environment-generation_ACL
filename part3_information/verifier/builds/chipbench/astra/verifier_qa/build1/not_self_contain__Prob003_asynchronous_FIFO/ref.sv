// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule #(parameter WIDTH=8, DEPTH=16)(
    input wire wclk,
    input wire rclk,
    input wire wrstn,
    input wire rrstn,
    input wire winc,
    input wire rinc,
    input wire [WIDTH-1:0] wdata,
    output logic wfull,
    output logic rempty,
    output logic [WIDTH-1:0] rdata);
localparam AW=$clog2(DEPTH);
reg [AW:0] wp,rp,wgray,rgray,rg1,rg2,wg1,wg2;
wire [AW:0] local_wgray=wp^(wp>>1), local_rgray=rp^(rp>>1);
assign wfull=local_wgray=={~rg2[AW:AW-1],rg2[AW-2:0]};
assign rempty=local_rgray==wg2;
always @(posedge wclk or negedge wrstn)
 if(!wrstn) begin wp<=0; wgray<=0; rg1<=0; rg2<=0; end
 else begin
   if(winc && !wfull) wp<=wp+1'b1;
   wgray<=local_wgray; rg1<=rgray; rg2<=rg1;
 end
always @(posedge rclk or negedge rrstn)
 if(!rrstn) begin rp<=0; rgray<=0; wg1<=0; wg2<=0; end
 else begin
   if(rinc && !rempty) rp<=rp+1'b1;
   rgray<=local_rgray; wg1<=wgray; wg2<=wg1;
 end
dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(
 .wclk(wclk),.wenc(winc && !wfull),.waddr(wp[AW-1:0]),.wdata(wdata),
 .rclk(rclk),.renc(rinc && !rempty),.raddr(rp[AW-1:0]),.rdata(rdata));
endmodule

// Provided shared RAM: candidates must not redeclare this module.
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
 input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
