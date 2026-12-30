// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule #(parameter WIDTH=8, DEPTH=16)(
  input wire clk,
  input wire rst_n,
  input wire winc,
  input wire rinc,
  input wire [WIDTH-1:0] wdata,
  output logic wfull,
  output logic rempty,
  output logic [WIDTH-1:0] rdata
);
localparam AW=$clog2(DEPTH);
integer used,wp,rp;reg [WIDTH-1:0] memory[0:DEPTH-1];
assign wfull=used==DEPTH;assign rempty=used==0;
wire push=winc&&!wfull;wire pop=rinc&&!rempty;
always @(posedge clk or negedge rst_n) if(!rst_n) begin used<=0;wp<=0;rp<=0;end
else begin
 case({push,pop})2'b10:used<=used+1;2'b01:used<=used-1;endcase
 if(push) wp<=wp==DEPTH-1?0:wp+1;
 if(pop) rp<=rp==DEPTH-1?0:rp+1;
end
always @(posedge clk) begin if(push) memory[wp]<=wdata;if(pop) rdata<=memory[rp];end
endmodule
