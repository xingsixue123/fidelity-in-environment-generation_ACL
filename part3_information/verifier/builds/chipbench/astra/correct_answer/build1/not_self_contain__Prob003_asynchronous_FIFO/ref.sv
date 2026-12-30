// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule #(parameter WIDTH=8, DEPTH=16)(
    input wclk,
    input rclk,
    input wrstn,
    input rrstn,
    input winc,
    input rinc,
    input  [WIDTH-1:0] wdata,
    output reg wfull,
    output reg rempty,
    output reg  [WIDTH-1:0] rdata
);
localparam AW=$clog2(DEPTH);reg [AW:0] wp,rp,wp_send,rp_send,wp_stage,wp_seen,rp_stage,rp_seen;
 reg [WIDTH-1:0] mem[0:DEPTH-1];
 always @* begin wfull=(wp==(rp_seen ^ DEPTH));rempty=(rp==wp_seen);end
 always @(posedge wclk or negedge wrstn)if(!wrstn)begin wp<=0;wp_send<=0;rp_stage<=0;rp_seen<=0;end
 else begin wp_send<=wp;rp_stage<=rp_send;rp_seen<=rp_stage;
 if(winc&&!wfull)begin mem[wp[AW-1:0]]<=wdata;wp<=wp+1'b1;end end
 always @(posedge rclk or negedge rrstn)if(!rrstn)begin rp<=0;rp_send<=0;wp_stage<=0;wp_seen<=0;end
 else begin rp_send<=rp;wp_stage<=wp_send;wp_seen<=wp_stage;if(rinc&&!rempty)begin rdata<=mem[rp[AW-1:0]];rp<=rp+1'b1;end end
endmodule
