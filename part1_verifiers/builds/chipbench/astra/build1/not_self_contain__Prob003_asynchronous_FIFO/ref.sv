// Behavioral oracle derived from the task prompt.
module RefModule #(parameter WIDTH=8, parameter DEPTH=16) (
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
reg [AW:0] wp,rp,w_export,r_export,r_sync1,r_sync2,w_sync1,w_sync2;
reg [WIDTH-1:0] mem[0:DEPTH-1];
assign wfull=(wp==(r_sync2 ^ DEPTH));
assign rempty=(rp==w_sync2);
// Binary values are sufficient for a behavioral CDC oracle. The extra local
// register implements the explicitly specified one-source-plus-two-destination delay.
always @(posedge wclk or negedge wrstn) begin
 if(!wrstn) begin wp<=0; w_export<=0; r_sync1<=0; r_sync2<=0; end
 else begin
  w_export<=wp; r_sync1<=r_export; r_sync2<=r_sync1;
  if(winc && !wfull) begin mem[wp[AW-1:0]]<=wdata; wp<=wp+1'b1; end
 end
end
always @(posedge rclk or negedge rrstn) begin
 if(!rrstn) begin rp<=0; r_export<=0; w_sync1<=0; w_sync2<=0; end
 else begin
  r_export<=rp; w_sync1<=w_export; w_sync2<=w_sync1;
  if(rinc && !rempty) begin rdata<=mem[rp[AW-1:0]]; rp<=rp+1'b1; end
 end
end
endmodule
