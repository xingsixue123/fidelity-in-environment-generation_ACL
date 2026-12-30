`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [1:0] wave_choice,
    output reg [4:0] wave
);
reg [1:0] prior;integer phase;reg down;reg square_high;
always @(posedge clk or negedge rst_n)if(!rst_n)begin wave<=0;prior<=0;phase<=0;down<=1;square_high<=0;end
else begin prior<=wave_choice;
case(wave_choice)
0:begin
 if(prior!=0)begin phase<=1;square_high<=0;end
 else if(phase==10)begin wave<=square_high?0:20;square_high<=!square_high;phase<=1;end
 else phase<=phase+1;
end
1:begin wave<=(wave==20)?0:wave+1'b1;down<=1;end
2:begin
 if(wave==0)begin wave<=1;down<=0;end
 else if(wave==20)begin wave<=19;down<=1;end
 else if(prior!=2 || down)begin wave<=wave-1'b1;down<=1;end
 else wave<=wave+1'b1;
end
endcase end
endmodule
