`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [1:0] wave_choice,
    output logic [4:0] wave
);

integer square_phase;
reg direction_up;
reg [1:0] previous;
wire changed=previous!=wave_choice;
always @(posedge clk or negedge rst_n)begin
 if(!rst_n)begin wave<=0;square_phase<=0;direction_up<=1;previous<=0;end
 else begin
  previous<=wave_choice;
  square_phase<=((changed?0:square_phase)==9)?0:(changed?0:square_phase)+1;
  case(wave_choice)
   0:if((changed?0:square_phase)==9)wave<=(wave==20)?0:20;
   1:wave<=(wave==20)?0:wave+1'b1;
   2:if(changed?(wave==0):direction_up)begin
      if(wave==20)begin wave<=19;direction_up<=0;end
      else begin wave<=wave+1'b1;direction_up<=1;end
     end else begin
      if(wave==0)begin wave<=1;direction_up<=1;end
      else begin wave<=wave-1'b1;direction_up<=0;end
     end
  endcase
 end
end
endmodule
