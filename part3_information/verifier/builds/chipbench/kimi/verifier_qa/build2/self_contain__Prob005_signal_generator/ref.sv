module RefModule(input clk,rst_n,input[1:0]wave_choice,output reg[4:0]wave);reg[4:0]square_count;reg triangle_down;reg[1:0]previous_choice;
always @(posedge clk or negedge rst_n)if(!rst_n)begin wave<=0;square_count<=0;triangle_down<=0;previous_choice<=0;end else begin previous_choice<=wave_choice;
 case(wave_choice)
 0:begin if(square_count==19)square_count<=0;else square_count<=square_count+1;if(square_count==9)wave<=20;else if(square_count==19)wave<=0;end
 1:begin if(wave==20)wave<=0;else wave<=wave+1;end
 2:begin if(previous_choice!=2)begin if(wave==0)begin wave<=1;triangle_down<=0;end else begin wave<=wave-1;triangle_down<=1;end end
  else if(wave==0)begin wave<=1;triangle_down<=0;end else if(wave==20)begin wave<=19;triangle_down<=1;end else if(triangle_down)wave<=wave-1;else wave<=wave+1;end
 endcase end endmodule
