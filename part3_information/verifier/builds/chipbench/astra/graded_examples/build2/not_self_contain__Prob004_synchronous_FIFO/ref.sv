// Behavioral oracle; only externally specified behavior is modeled.
module RefModule#(parameter WIDTH=8, DEPTH=16)(
    input wire clk,
    input wire rst_n,
    input wire winc,
    input wire rinc,
    input wire [WIDTH-1:0] wdata,
    output logic wfull,
    output logic rempty,
    output logic [WIDTH-1:0] rdata);
integer wp,rp,used;reg [WIDTH-1:0] memory[0:DEPTH-1];
wire wr=winc&&!wfull;wire rd=rinc&&!rempty;
assign wfull=used==DEPTH;assign rempty=used==0;
always @(posedge clk or negedge rst_n)begin
if(!rst_n)begin wp<=0;rp<=0;used<=0;end
else begin
 if(wr)wp<=(wp==DEPTH-1)?0:wp+1;
 if(rd)rp<=(rp==DEPTH-1)?0:rp+1;
 case({wr,rd})2'b10:used<=used+1;2'b01:used<=used-1;endcase
end end
always @(posedge clk)begin if(wr)memory[wp]<=wdata;if(rd)rdata<=memory[rp];end
endmodule
