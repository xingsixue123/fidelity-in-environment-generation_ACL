`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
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
integer occupied,wp,rp;
reg [WIDTH-1:0] memory[0:DEPTH-1];
wire write_ok=winc&&!wfull, read_ok=rinc&&!rempty;
always @* begin wfull=(occupied==DEPTH); rempty=(occupied==0); end
always @(posedge clk) begin
 if(write_ok) memory[wp]<=wdata;
 if(read_ok) rdata<=memory[rp];
end
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin occupied<=0; wp<=0; rp<=0; end
 else begin
  if(write_ok) wp<=(wp==DEPTH-1)?0:wp+1;
  if(read_ok) rp<=(rp==DEPTH-1)?0:rp+1;
  case({write_ok,read_ok}) 2'b10:occupied<=occupied+1; 2'b01:occupied<=occupied-1; endcase
 end

endmodule
