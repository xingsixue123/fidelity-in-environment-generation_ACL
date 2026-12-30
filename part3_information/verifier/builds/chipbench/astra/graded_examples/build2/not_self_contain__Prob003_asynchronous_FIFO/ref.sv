// Behavioral oracle; only externally specified behavior is modeled.
module RefModule#(parameter WIDTH=8, DEPTH=16)(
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
reg [AW:0] wp,rp,wp_export,rp_export,wr1,wr2,rd1,rd2;
reg [WIDTH-1:0] memory[0:DEPTH-1];
assign wfull=(wp=={~rd2[AW],rd2[AW-1:0]});assign rempty=(rp==wr2);
always @(posedge wclk or negedge wrstn)begin
 if(!wrstn)begin wp<=0;wp_export<=0;rd1<=0;rd2<=0;end
 else begin if(winc&&!wfull)wp<=wp+1'b1;wp_export<=wp;rd1<=rp_export;rd2<=rd1;end
end
always @(posedge rclk or negedge rrstn)begin
 if(!rrstn)begin rp<=0;rp_export<=0;wr1<=0;wr2<=0;end
 else begin if(rinc&&!rempty)rp<=rp+1'b1;rp_export<=rp;wr1<=wp_export;wr2<=wr1;end
end
always @(posedge wclk)if(winc&&!wfull)memory[wp[AW-1:0]]<=wdata;
always @(posedge rclk)if(rinc&&!rempty)rdata<=memory[rp[AW-1:0]];
endmodule
