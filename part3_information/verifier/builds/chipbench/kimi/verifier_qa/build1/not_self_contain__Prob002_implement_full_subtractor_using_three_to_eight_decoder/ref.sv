module RefModule(input A,B,Ci,output D,Co);
wire y0,y1,y2,y3,y4,y5,y6,y7;decoder_38 dec(1'b1,Ci,B,A,y0,y1,y2,y3,y4,y5,y6,y7);
assign D=~(y1&y2&y4&y7);assign Co=~(y1&y2&y3&y7);
endmodule
