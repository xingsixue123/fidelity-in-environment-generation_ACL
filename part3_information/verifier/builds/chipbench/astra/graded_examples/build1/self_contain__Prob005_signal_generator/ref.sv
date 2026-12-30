// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst_n,
  input wire [1:0] wave_choice,
  output logic [4:0] wave
);
integer phase;reg up;reg [1:0] prev;
wire changed=prev!=wave_choice;wire rising=changed?(wave==0):up;
always @(posedge clk or negedge rst_n) if(!rst_n) begin wave<=0;phase<=0;up<=1;prev<=0;end
else begin prev<=wave_choice;
 phase<=changed?1:(phase==9?0:phase+1);
 case(wave_choice)
 0:if(!changed && phase==9) wave<=wave==20?0:20;
 1:wave<=wave==20?0:wave+1'b1;
 2:if(rising) begin wave<=wave==20?19:wave+1'b1;up<=wave!=20;end
   else begin wave<=wave==0?1:wave-1'b1;up<=wave==0;end
 endcase
end
endmodule
