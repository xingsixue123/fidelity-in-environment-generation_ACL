module RefModule(clk,rst_n,wave_choice,wave);
input wire clk;
input wire rst_n;
input wire [1:0] wave_choice;
output reg [4:0] wave;
reg [4:0] sqcnt;reg dir;reg [1:0] prev_choice;always @(posedge clk or negedge rst_n)if(!rst_n)begin wave<=0;sqcnt<=0;dir<=0;prev_choice<=0;end else begin prev_choice<=wave_choice;case(wave_choice)0:begin if(prev_choice!=0)begin sqcnt<=1;end else if(sqcnt==9)begin sqcnt<=0;wave<=wave==20?0:20;end else sqcnt<=sqcnt+1'b1;end 1:wave<=wave==20?0:wave+1'b1;2:begin if(prev_choice!=2)begin if(wave==0)begin wave<=1;dir<=1;end else begin wave<=wave-1'b1;dir<=0;end end else if(!dir)begin if(wave==0)begin dir<=1;wave<=1;end else wave<=wave-1'b1;end else if(wave==20)begin dir<=0;wave<=19;end else wave<=wave+1'b1;end endcase end
endmodule
