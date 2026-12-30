// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input [1:0] wave_choice,
    output reg [4:0] wave
);
integer phase;reg up;reg [1:0] previous;
 always @(posedge clk or negedge rst_n)if(!rst_n)begin wave<=0;phase<=0;up<=1;previous<=0;end
 else begin previous<=wave_choice;
 if(previous!=wave_choice)phase<=1;else phase<=phase==9?0:phase+1;
 case(wave_choice)
 0:if(previous==wave_choice&&phase==9)wave<=wave==20?0:20;
 1:wave<=wave==20?0:wave+1'b1;
 2:begin
 if((previous!=wave_choice&&wave==0)||(previous==wave_choice&&up))begin
 if(wave==20)begin wave<=19;up<=0;end else begin wave<=wave+1'b1;up<=1;end end
 else if(wave==0)begin wave<=1;up<=1;end else begin wave<=wave-1'b1;up<=0;end end
 endcase end
endmodule
