// Behavioral oracle derived from the task prompt.
module RefModule #(parameter WIDTH=8, parameter DEPTH=16) (
    input wire clk,
    input wire rst_n,
    input wire winc,
    input wire rinc,
    input wire [WIDTH-1:0] wdata,
    output logic wfull,
    output logic rempty,
    output logic [WIDTH-1:0] rdata
);
reg [WIDTH-1:0] mem[0:DEPTH-1];
integer wp,rp,used;
wire push=winc && !wfull;
wire pop=rinc && !rempty;
assign wfull=used==DEPTH;
assign rempty=used==0;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin wp<=0; rp<=0; used<=0; end
 else begin
  if(push) begin mem[wp]<=wdata; wp<=wp==DEPTH-1?0:wp+1; end
  if(pop) begin rdata<=mem[rp]; rp<=rp==DEPTH-1?0:rp+1; end
  case({push,pop}) 2'b10:used<=used+1;2'b01:used<=used-1;default:used<=used;endcase
 end
end
endmodule
