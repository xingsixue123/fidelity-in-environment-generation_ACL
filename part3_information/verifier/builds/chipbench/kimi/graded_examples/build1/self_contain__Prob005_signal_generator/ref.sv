module RefModule(input clk,rst_n,input [1:0] wave_choice,output reg [4:0] wave);
 reg [3:0] count;reg direction;reg [1:0] previous_choice;
 wire changed=wave_choice!=previous_choice;
 wire [3:0] count_now=changed?0:count;
 wire direction_now=changed?(wave==0):direction;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin wave<=0;count<=0;direction<=1;previous_choice<=0;end
  else begin
   previous_choice<=wave_choice;count<=(count_now==9)?0:count_now+1;
   case(wave_choice)
    0:if(count_now==9)wave<=(wave==20)?0:20;
    1:wave<=(wave==20)?0:wave+1;
    2:if(direction_now)begin
      if(wave==20)begin wave<=19;direction<=0;end else begin wave<=wave+1;direction<=1;end
     end else begin
      if(wave==0)begin wave<=1;direction<=1;end else begin wave<=wave-1;direction<=0;end
     end
    default:wave<=wave;
   endcase
  end
 end
endmodule
