// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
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
  output logic [WIDTH-1:0] rdata
);
localparam AW=$clog2(DEPTH);
reg [AW:0] wp,rp,wp_export,rp_export,wp_meta,wp_seen,rp_meta,rp_seen;
reg [WIDTH-1:0] memory[0:DEPTH-1];
assign wfull=(wp== (rp_seen ^ (1<<AW)));
assign rempty=(rp==wp_seen);
wire push=winc&&!wfull;wire pop=rinc&&!rempty;
always @(posedge wclk or negedge wrstn) if(!wrstn) begin wp<=0;wp_export<=0;rp_meta<=0;rp_seen<=0;end
else begin if(push) wp<=wp+1'b1;wp_export<=wp;rp_meta<=rp_export;rp_seen<=rp_meta;end
always @(posedge rclk or negedge rrstn) if(!rrstn) begin rp<=0;rp_export<=0;wp_meta<=0;wp_seen<=0;end
else begin if(pop) rp<=rp+1'b1;rp_export<=rp;wp_meta<=wp_export;wp_seen<=wp_meta;end
always @(posedge wclk) if(push) memory[wp[AW-1:0]]<=wdata;
always @(posedge rclk) if(pop) rdata<=memory[rp[AW-1:0]];
endmodule
