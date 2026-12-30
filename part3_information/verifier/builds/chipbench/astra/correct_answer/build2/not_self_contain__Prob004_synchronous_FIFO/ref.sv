`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule #(parameter WIDTH=8,DEPTH=16) (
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
reg [WIDTH-1:0] memory[0:DEPTH-1];
reg [AW-1:0] write_index,read_index;
integer occupancy;
wire accept_write=winc && !wfull;
wire accept_read=rinc && !rempty;
assign wfull=(occupancy==DEPTH);
assign rempty=(occupancy==0);
always @(posedge clk)begin
 if(accept_write)memory[write_index]<=wdata;
 if(accept_read)rdata<=memory[read_index];
end
always @(posedge clk or negedge rst_n)
 if(!rst_n)begin write_index<=0;read_index<=0;occupancy<=0;end
 else begin
  if(accept_write)write_index<=(write_index==DEPTH-1)?0:write_index+1'b1;
  if(accept_read)read_index<=(read_index==DEPTH-1)?0:read_index+1'b1;
  case({accept_write,accept_read})2'b10:occupancy<=occupancy+1;2'b01:occupancy<=occupancy-1;endcase
 end

endmodule
